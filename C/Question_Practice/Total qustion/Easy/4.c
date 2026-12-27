#include <stdio.h>

int main()
{
    int a;
    int b;
    printf("Enter your furst number : \n");
    scanf("%d", &a);
    printf("Enter your second number : \n");
    scanf("%d", &b);
    if (a < b)
    {
        printf("%d is a big number \n", b);
    }
    else
        printf("%d is a big number \n", a);

    return 0;
}