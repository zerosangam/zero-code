#include <stdio.h>
int squre(int a, int b)
{
    if (a < b)
    {
        return b;
    }
    else
        return a;
}

int main()
{
    int a, b;
    printf("Enter i number : \n");
    scanf("%d", &a);
    printf("Enter ii number : \n");
    scanf("%d", &b);
    printf("The big number is : %d \n", squre(a, b));

    return 0;
}