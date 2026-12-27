#include <stdio.h>
int main()
{
    int a, b, c;
    printf("Enter 1 number : ");
    scanf("%d", &a);

    printf("Enter 2 number : ");
    scanf("%d", &b);

    printf("Enter 3 number : ");
    scanf("%d", &c);

    if (a <= b && a <= c)
    {
        printf(" %d is small nubmer \n", a);
    }
    else if (b <= c && b <= a)
    {
        printf(" %d is small nubmer \n", b);
    }
    else
        printf(" %d is small nubmer \n", c);

    return 0;
}
