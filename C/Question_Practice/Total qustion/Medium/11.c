#include <stdio.h>

int main()
{
    int units, a;
    printf("Enter your nuits : \n");
    scanf("%d", &units);
    if (units <= 100)
    {
        a = units * 5;
    }
    else if (units <= 200)
    {
        a = 100 * 5 + (a - 100) * 7;
    }
    else
    {
        a = 100 * 5 + 100 * 7 + (a - 100) * 10;
    }
    printf("Total paying  amount : %d₹\n", a);
    return 0;
}